/* money */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var amount = function () { return SM.amount.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var badge = function () { return SM.badge.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var mini = function () { return SM.mini.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };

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

  SM.screenMoney = screenMoney;
})(window.SM = window.SM || {});
