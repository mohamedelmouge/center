/* بوابة الطالب — تطبيق الموبايل.
   كل الأرقام والأسماء والملخّصات بتيجي من السيرفر (center/api.py)، والواجهة
   هنا بس بترسمها. مفيش أي بيانات سنتر مكتوبة جوه التطبيق. */
(function () {
  'use strict';

  // Read by the server when it publishes a build, and compared against it on
  // every launch so a new version is offered instead of pushed.
  var APP_ID = 'student';
  var APP_VERSION_CODE = 5;
  var APP_VERSION_NAME = '1.4';

  var KEY_SERVER = 'sm.server';
  var KEY_TOKEN = 'sm.token';
  var KEY_STUDENT = 'sm.student';
  var KEY_CENTER = 'sm.center';

  var state = { server: '', token: '', code: '', student: null, center: null, tab: 'home' };

  // ------------------------------------------------------------------ utils
  function $(id) { return document.getElementById(id); }

  function esc(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function store(key, value) {
    try {
      if (value === null) { window.localStorage.removeItem(key); }
      else { window.localStorage.setItem(key, value); }
    } catch (e) { /* storage blocked: the app still works for this session */ }
  }

  function read(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }

  function money(value) { return value && value.label ? value.label : '—'; }

  // Arabic counts: 1 / 2 / 3-10 / 11+ each take a different form.
  function count(count, one, two, few, many) {
    var n = Number(count) || 0;
    if (n === 1) { return one; }
    if (n === 2) { return two; }
    if (n >= 3 && n <= 10) { return n + ' ' + few; }
    return n + ' ' + many;
  }

  // "15.00" -> "15", "15.50" -> "15.5"
  function score(value) {
    return String(value === null || value === undefined ? '' : value).replace(/\.0+$/, '');
  }

  function toast(text) {
    var box = $('toast');
    box.textContent = text;
    box.hidden = false;
    window.clearTimeout(toast._timer);
    toast._timer = window.setTimeout(function () { box.hidden = true; }, 3200);
  }

  // The student number is the identity in this app: no name is shown anywhere.
  function studentLabel(student) {
    var code = String((student && student.code) || '').trim();
    return code ? 'طالب رقم ' + code : 'طالب';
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
    var student = state.student || {};
    $('me-name').textContent = studentLabel(student);
    var center = state.center || {};
    $('center-name').textContent = center.name || 'السنتر';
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
      if (status === 401) { showLogin('انتهت الجلسة. سجّل الدخول تاني.'); return; }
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

  // ------------------------------------------------------------------ views
  function demoBanner(data) {
    return data.center && data.center.demo
      ? '<div class="alert warn">البيانات المعروضة تجريبية (Sample)</div>'
      : '';
  }

  function row(title, sub, side) {
    return '<div class="row"><div class="main"><div class="title">' + title + '</div>' +
      (sub ? '<div class="sub">' + sub + '</div>' : '') + '</div>' +
      '<div class="side">' + side + '</div></div>';
  }

  function empty(text) { return '<div class="empty">' + esc(text) + '</div>'; }

  function subjectRows(subjects) {
    return (subjects || []).map(function (item) {
      var badge = item.paid === null
        ? '<span class="badge neutral">بالحصة</span>'
        : (item.paid ? '<span class="badge ok">مدفوع</span>' : '<span class="badge bad">غير مدفوع</span>');
      return row(esc(item.name), 'اشتراك الشهر ' + esc(money(item.due)) +
        (item.per ? ' • ' + esc(item.attended) + ' من ' + esc(item.per) + ' حصة' : ''), badge);
    }).join('');
  }

  function renderHome(data) {
    var month = data.month || {};
    var student = data.student || {};
    var payBlock;
    if (month.paid === null) {
      payBlock = '<div class="stat"><div class="label">طريقة الدفع</div>' +
        '<div class="value" style="font-size:15px"><span class="badge neutral">بالحصة</span></div>' +
        '<div class="hint">بتدفع ' + esc(money(student.session_price)) + ' مع كل حصة</div></div>';
    } else {
      payBlock = '<div class="stat"><div class="label">اشتراك ' + esc(month.label) + '</div>' +
        '<div class="value" style="font-size:15px">' +
        (month.paid ? '<span class="badge ok">مدفوع</span>' : '<span class="badge bad">غير مدفوع</span>') +
        '</div><div class="hint">' +
        (month.paid_through_label ? 'مدفوع حتى ' + esc(month.paid_through_label) : 'مفيش اشتراك مسجل') +
        '</div></div>';
    }

    var videos = data.videos || [];
    var videosBlock = videos.length
      ? '<div class="section"><div class="section-head"><h2>فيديوهات</h2>' +
        '<button class="btn small" type="button" data-go="videos">كل الفيديوهات' +
        (data.videos_count > videos.length ? ' (' + esc(data.videos_count) + ')' : '') + '</button></div>' +
        '<div class="section-body tight"><div class="rows">' + videos.map(videoCard).join('') + '</div></div></div>'
      : '';

    var grades = (data.grades || []).map(function (g) {
      return row(esc(g.title), esc(g.date.label), '<span class="amount">' + esc(score(g.score)) + ' من ' + esc(score(g.max)) + '</span>' +
        ' <span class="badge ' + (g.percent >= 50 ? 'ok' : 'bad') + '">' + esc(g.percent) + '%</span>');
    }).join('');

    var attendance = (data.attendance || []).map(function (a) {
      return row(esc(a.date.label), esc(a.group || ''),
        a.status === 'makeup' ? '<span class="badge warn">' + esc(a.status_label) + '</span>'
          : '<span class="badge ok">' + esc(a.status_label) + '</span>');
    }).join('');

    var payments = (data.payments || []).map(function (p) {
      return row(esc(p.date.label), esc(p.kind_label) + (p.note ? ' — ' + esc(p.note) : ''),
        '<span class="amount">' + esc(money(p.amount)) + '</span>');
    }).join('');

    var subjects = month.subjects || student.subjects || [];
    var subjectLine = subjects.length
      ? subjects.map(function (row) { return row.name; }).join('، ')
      : student.group;
    if (subjects.length) {
      payBlock = '<div class="stat"><div class="label">اشتراك ' + esc(month.label) + '</div>' +
        '<div class="value" style="font-size:14px">' +
        (month.unpaid_count ? '<span class="badge bad">' + esc(month.unpaid_count) + ' مادة مش مدفوعة</span>'
          : '<span class="badge ok">كله مدفوع</span>') +
        '</div><div class="hint">' + esc(subjects.length) + ' مادة، كل واحدة باشتراكها</div></div>';
    }

    var kv = [
      ['رقم الطالب', student.code], ['المواد', subjectLine],
      ['المرحلة', student.stage], ['المدرس', student.teacher], ['ميعاد الحصة', student.time],
      ['أيام الحصة', student.days], ['الحصة الجاية', data.next_session && data.next_session.label]
    ].map(function (pair) {
      return '<div class="cell"><div class="k">' + esc(pair[0]) + '</div>' +
        '<div class="v">' + esc(pair[1] || '—') + '</div></div>';
    }).join('');

    $('view').innerHTML = demoBanner(data) +
      '<div class="grid-2">' +
        '<div class="stat primary"><div class="label">حصصي المتبقية في ' + esc(month.label) + '</div>' +
          '<div class="value">' + esc(month.remaining) + ' من ' + esc(month.per_month) + '</div>' +
          '<div class="hint">حضرت ' + esc(month.attended) + ' حصة الشهر ده</div></div>' +
        payBlock +
        '<div class="stat"><div class="label">متوسط درجاتي</div>' +
          '<div class="value">' + (data.average === null ? '—' : esc(data.average) + '%') + '</div>' +
          '<div class="hint">' + esc((data.grades || []).length) + ' من آخر الدرجات</div></div>' +
        '<div class="stat"><div class="label">دفعت الشهر ده</div>' +
          '<div class="value" style="font-size:17px">' + esc(money(month.month_total)) + '</div>' +
          '<div class="hint">إجمالي كل المدفوع ' + esc(money(month.paid_total)) + '</div></div>' +
      '</div>' +
      videosBlock +
      '<div class="section"><div class="section-head"><h2>المواد والاشتراك</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (subjectRows(subjects) || empty('مش متسجل في مواد')) +
        '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>بياناتي</h2></div>' +
        '<div class="section-body"><div class="kv">' + kv + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>آخر الدرجات</h2>' +
        '<button class="btn small" type="button" data-go="grades">كل الدرجات</button></div>' +
        '<div class="section-body tight"><div class="rows">' + (grades || empty('مفيش درجات مسجلة لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>آخر حضور</h2>' +
        '<button class="btn small" type="button" data-go="attendance">كل الحضور</button></div>' +
        '<div class="section-body tight"><div class="rows">' + (attendance || empty('مفيش حضور مسجل لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>آخر المدفوعات</h2>' +
        '<button class="btn small" type="button" data-go="payments">كل المدفوعات</button></div>' +
        '<div class="section-body tight"><div class="rows">' + (payments || empty('مفيش مدفوعات مسجلة لسه')) + '</div></div></div>';
    bindGo();
  }

  function renderAttendance(data) {
    var month = data.month || {};
    var months = (data.months || []).map(function (m) {
      return row(esc(m.label), esc(m.makeup ? 'منها ' + m.makeup + ' تعويض' : ''),
        '<span class="amount">' + esc(count(m.count, 'حصة واحدة', 'حصتان', 'حصص', 'حصة')) + '</span>');
    }).join('');
    var records = (data.records || []).map(function (a) {
      return row(esc(a.date.label), esc(a.group || '') + (a.time ? ' — ' + esc(a.time) : ''),
        a.status === 'makeup' ? '<span class="badge warn">' + esc(a.status_label) + '</span>'
          : '<span class="badge ok">' + esc(a.status_label) + '</span>');
    }).join('');

    $('view').innerHTML = demoBanner(data) +
      '<div class="grid-2">' +
        '<div class="stat primary"><div class="label">المتبقي في ' + esc(month.label) + '</div>' +
          '<div class="value">' + esc(month.remaining) + ' من ' + esc(month.per_month) + '</div></div>' +
        '<div class="stat"><div class="label">حضرت الشهر ده</div>' +
          '<div class="value">' + esc(month.attended) + '</div></div>' +
      '</div>' +
      '<div class="section"><div class="section-head"><h2>الحضور بالشهر</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (months || empty('مفيش حضور مسجل لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>كل السجلات</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (records || empty('مفيش حضور مسجل لسه')) + '</div></div></div>';
  }

  function renderGrades(data) {
    var rows = (data.rows || []).map(function (g) {
      return row(esc(g.title), esc(g.date.label) + (g.group ? ' — ' + esc(g.group) : ''),
        '<span class="amount">' + esc(score(g.score)) + ' من ' + esc(score(g.max)) + '</span> ' +
        '<span class="badge ' + (g.percent >= 50 ? 'ok' : 'bad') + '">' + esc(g.percent) + '%</span>');
    }).join('');
    $('view').innerHTML = demoBanner(data) +
      '<div class="stat primary"><div class="label">متوسط الدرجات</div>' +
        '<div class="value">' + (data.average === null ? '—' : esc(data.average) + '%') + '</div>' +
        '<div class="hint">' + esc(count((data.rows || []).length, 'درجة واحدة مسجلة', 'درجتين مسجلتين', 'درجات مسجلة', 'درجة مسجلة')) + '</div></div>' +
      '<div class="section"><div class="section-head"><h2>الدرجات</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (rows || empty('مفيش درجات مسجلة لسه')) + '</div></div></div>';
  }

  function renderPayments(data) {
    var month = data.month || {};
    var student = data.student || {};
    var months = (data.months || []).map(function (m) {
      return row(esc(m.label), esc(count(m.count, 'دفعة واحدة', 'دفعتين', 'دفعات', 'دفعة')),
        '<span class="amount">' + esc(money(m.total)) + '</span>');
    }).join('');
    var rows = (data.rows || []).map(function (p) {
      return row(esc(p.date.label), esc(p.kind_label) + (p.note ? ' — ' + esc(p.note) : ''),
        '<span class="amount">' + esc(money(p.amount)) + '</span>');
    }).join('');
    var status = month.paid === null
      ? '<span class="badge neutral">بالحصة</span>'
      : (month.paid ? '<span class="badge ok">مدفوع</span>' : '<span class="badge bad">غير مدفوع</span>');
    var fee = month.paid === null ? student.session_price : student.monthly_fee;

    $('view').innerHTML = demoBanner(data) +
      '<div class="grid-2">' +
        '<div class="stat primary"><div class="label">' +
          (month.paid === null ? 'طريقة الدفع' : 'اشتراك ' + esc(month.label)) + '</div>' +
          '<div class="value" style="font-size:15px">' + status + '</div>' +
          '<div class="hint">' + esc(month.paid === null ? 'سعر الحصة ' + money(fee) : 'قيمة الاشتراك ' + money(fee)) + '</div></div>' +
        '<div class="stat"><div class="label">دفعت الشهر ده</div>' +
          '<div class="value" style="font-size:17px">' + esc(money(month.month_total)) + '</div>' +
          '<div class="hint">إجمالي كل المدفوع ' + esc(money(month.paid_total)) + '</div></div>' +
      '</div>' +
      '<div class="section"><div class="section-head"><h2>اشتراك ' + esc(month.label) + ' لكل مادة</h2></div>' +
        '<div class="section-body tight"><div class="rows">' +
        (subjectRows(month.subjects) || empty('مفيش مواد مسجلة')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>المدفوعات بالشهر</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (months || empty('مفيش مدفوعات مسجلة لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>كل الدفعات</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (rows || empty('مفيش مدفوعات مسجلة لسه')) + '</div></div></div>';
  }

  function renderCard(data) {
    var student = data.student || {};
    var center = data.center || {};
    var meta = student.group || 'مش متسجل';
    if (student.stage && meta.indexOf(student.stage) < 0) { meta += ' — ' + student.stage; }
    $('view').innerHTML = demoBanner(data) +
      '<div class="student-card">' +
        '<div class="sc-top"><div>' +
          '<div class="sc-kicker">رقم الطالب</div>' +
          '<div class="sc-name num">' + esc(student.code) + '</div>' +
          '<div class="sc-meta">' + esc(meta) + '</div>' +
        '</div></div>' +
        '<div class="barcode-box" id="barcode">' + (data.svg || '') + '</div>' +
        '<div class="card-foot"><span>' + esc(center.name || '') + '</span><span>كارت الطالب</span></div>' +
      '</div>' +
      ((data.barcodes || []).length > 1
        ? '<div class="section"><div class="section-head"><h2>باركود كل مادة</h2></div>' +
          '<div class="section-body tight"><div class="rows">' + data.barcodes.map(function (row) {
            return '<div class="row"><div class="main"><div class="title">' + esc(row.label) + '</div>' +
              '<div class="sub num">' + esc(row.code) + '</div></div>' +
              '<div class="side"><div class="barcode-box" style="width:120px">' + (row.svg || '') + '</div></div></div>';
          }).join('') + '</div></div></div>'
        : '') +
      '<div class="section"><div class="section-body"><p class="muted" style="font-size:13px">' +
        'ورّي الكارت ده للإدارة وقت الحضور، أو خلّيهم يكتبوا رقمك <b class="num">' + esc(student.code) + '</b>' +
      '</p></div></div>';
  }

  function bindGo() {
    var buttons = document.querySelectorAll('[data-go]');
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].onclick = function () { openTab(this.getAttribute('data-go')); };
    }
  }

  // ---------------------------------------------------------------- updates
  // The phone asks the server what the newest student app is, and offers it.
  // Nothing is installed by itself: the link opens in the phone's browser and
  // the student taps install. A newer version than this build shows a banner.
  function checkUpdate() {
    if (!state.server) { return; }
    api('/api/student-app/latest/', { method: 'GET' }, function (err, status, data) {
      if (err || status !== 200 || !data || !data.published) { return; }
      if (!data.version_code || Number(data.version_code) <= APP_VERSION_CODE) { return; }
      showUpdateBanner(data);
    });
  }

  function showUpdateBanner(data) {
    var shell = $('shell');
    if (!shell) { return; }
    var bar = $('update-bar');
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'update-bar';
      bar.className = 'alert warn';
      bar.style.margin = '10px 14px 0';
      bar.style.display = 'flex';
      bar.style.alignItems = 'center';
      bar.style.justifyContent = 'space-between';
      bar.style.gap = '8px';
      bar.style.flexWrap = 'wrap';
      shell.insertBefore(bar, shell.firstChild);
    }
    bar.innerHTML = '<span>فيه نسخة جديدة من التطبيق (' + esc(data.version_name || '') + ').</span>' +
      '<a class="btn small primary" href="' + esc(data.url) + '">نزّل التحديث</a>';
    bar.hidden = false;
  }

  // ---------------------------------------------------------------- videos
  // The list is the center's own: he adds a YouTube link in the web portal and
  // it is here the next time the app opens. The video plays in the phone's own
  // YouTube app or browser - nothing is downloaded and nothing is installed.
  function videoCard(item) {
    return '<a class="card" style="display:block;text-decoration:none;color:inherit" href="' + esc(item.url) + '">' +
      (item.thumb
        ? '<img src="' + esc(item.thumb) + '" alt="" style="width:100%;border-radius:10px;display:block" ' +
          'onerror="this.style.display=&quot;none&quot;">'
        : '') +
      '<div style="padding:10px 2px 2px">' +
      '<div style="font-weight:600;font-size:14px">' + esc(item.title) + '</div>' +
      (item.note ? '<div class="sub">' + esc(item.note) + '</div>' : '') +
      '<div class="sub">' + esc((item.date || {}).label || '') + ' • اضغط عشان يفتح في يوتيوب</div>' +
      '</div></a>';
  }

  function renderVideos(data) {
    var rows = data.videos || [];
    $('view').innerHTML = demoBanner(data) +
      '<div class="section"><div class="section-head"><h2>فيديوهات السنتر</h2>' +
      '<button class="btn small" type="button" data-go="home">رجوع</button></div>' +
      '<div class="section-body tight"><div class="rows">' +
      (rows.length ? rows.map(videoCard).join('') : empty('مفيش فيديوهات لسه')) +
      '</div></div></div>';
    bindGo();
  }

  // ------------------------------------------------------------------ tabs
  var TABS = {
    home: { path: '/api/home/', render: renderHome },
    videos: { path: '/api/videos/', render: renderVideos },
    attendance: { path: '/api/attendance/', render: renderAttendance },
    grades: { path: '/api/grades/', render: renderGrades },
    payments: { path: '/api/payments/', render: renderPayments },
    card: { path: '/api/card/', render: renderCard }
  };

  function openTab(tab) {
    var spec = TABS[tab] || TABS.home;
    setTab(tab);
    load(spec.path, spec.render);
  }

  // ------------------------------------------------------------------ auth
  function signOut(message) {
    if (offline) { offline.clear(); }
    if (state.token) {
      var token = state.token;
      api('/api/logout/', { method: 'POST' }, function () { void token; });
    }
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
        $('password').value = '';
        showShell();
        openTab('home');
        checkUpdate();
      });
  }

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
})();
