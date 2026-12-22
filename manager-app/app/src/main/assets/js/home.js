/* home */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var api = function () { return SM.api.apply(this, arguments); };
  var assistantsCardHTML = function () { return SM.assistantsCardHTML.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var groupRow = function () { return SM.groupRow.apply(this, arguments); };
  var isAssistant = function () { return SM.isAssistant.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var mini = function () { return SM.mini.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var shiftCardHTML = function () { return SM.shiftCardHTML.apply(this, arguments); };
  var stat = function () { return SM.stat.apply(this, arguments); };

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

  SM.screenHome = screenHome;
})(window.SM = window.SM || {});
