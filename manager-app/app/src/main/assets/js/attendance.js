/* attendance */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var offline = SM.offline;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var amount = function () { return SM.amount.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var groupRow = function () { return SM.groupRow.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var nativeScan = function () { return SM.nativeScan.apply(this, arguments); };
  var offlineScan = function () { return SM.offlineScan.apply(this, arguments); };
  var paintSync = function () { return SM.paintSync.apply(this, arguments); };
  var patchGroupRow = function () { return SM.patchGroupRow.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var renderScan = function () { return SM.renderScan.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var sessionEnded = function () { return SM.sessionEnded.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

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
          SM.groupsCache = null;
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
            SM.groupsCache = null;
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

  SM.scanResultHTML = scanResultHTML;
  SM.screenAttendance = screenAttendance;
})(window.SM = window.SM || {});
