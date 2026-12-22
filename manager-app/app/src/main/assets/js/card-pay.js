/* card-pay */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var amount = function () { return SM.amount.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var badge = function () { return SM.badge.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var goTab = function () { return SM.goTab.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var nativeScan = function () { return SM.nativeScan.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var sessionEnded = function () { return SM.sessionEnded.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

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
          SM.groupsCache = null;
          toast(data.message || 'تم تسجيل الدفعة');
          SM.history.pop();
          goTab('money');
        } else {
          box.textContent = (data && data.error) || 'تعذّر تسجيل الدفعة';
          box.hidden = false;
        }
      });
    };
  }

  SM.openScanPay = openScanPay;
  SM.lookupPay = lookupPay;
  SM.renderScanPay = renderScanPay;
})(window.SM = window.SM || {});
