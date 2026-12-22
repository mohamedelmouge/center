/* reports */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var amount = function () { return SM.amount.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var badge = function () { return SM.badge.apply(this, arguments); };
  var count = function () { return SM.count.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var stat = function () { return SM.stat.apply(this, arguments); };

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

  SM.screenReports = screenReports;
})(window.SM = window.SM || {});
