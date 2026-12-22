/* payment-form */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var amount = function () { return SM.amount.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var ensureOptions = function () { return SM.ensureOptions.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var openStudent = function () { return SM.openStudent.apply(this, arguments); };
  var optionTags = function () { return SM.optionTags.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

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
          SM.groupsCache = null;
          SM.history.pop();
          openStudent(student.id);
        } else {
          box.textContent = (data && data.error) || 'تعذّر تسجيل الدفعة';
          box.hidden = false;
        }
      });
    };
  }

  SM.openPaymentForm = openPaymentForm;
  SM.todayISO = todayISO;
  SM.renderPaymentForm = renderPaymentForm;
})(window.SM = window.SM || {});
