/* offline-ui */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_DEVICE = SM.KEY_DEVICE;
  var KEY_SERVER = SM.KEY_SERVER;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var read = function () { return SM.read.apply(this, arguments); };
  var scanResultHTML = function () { return SM.scanResultHTML.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };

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

  SM.clockLabel = clockLabel;
  SM.paintSync = paintSync;
  SM.adoptServerAddress = adoptServerAddress;
  SM.deviceKey = deviceKey;
  SM.deviceName = deviceName;
  SM.checkUpdate = checkUpdate;
  SM.paintServerShown = paintServerShown;
  SM.refreshSnapshot = refreshSnapshot;
  SM.runSync = runSync;
  SM.armAutoSync = armAutoSync;
  SM.makeupButtonHTML = makeupButtonHTML;
  SM.renderScan = renderScan;
  SM.offlineScan = offlineScan;
  SM.money = money;
  SM.amount = amount;
  SM.toast = toast;
  SM.closestAttr = closestAttr;
  SM.count = count;
  SM.offline = offline;
  SM.autoTimer = autoTimer;
})(window.SM = window.SM || {});
