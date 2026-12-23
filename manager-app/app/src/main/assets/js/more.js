/* more */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };

  // --------------------------------------------------------------- more menu
  // The tabs carry the work of the day. Everything a manager touches once in a
  // while lives here, so the bar stays at six buttons on a phone.
  var ITEMS = [
    ['more-devices', 'الأجهزة', 'الموبايلات المسموح لها بالدخول، والموافقة على الجديد'],
    ['more-announcements', 'الإعلانات', 'إعلان لكل السنتر أو لمجموعة أو لطالب'],
    ['more-parents', 'أولياء الأمور', 'حساب ولي الأمر وربطه بالطالب'],
    ['more-settings', 'إعدادات السنتر', 'الاسم والعملة والمراحل'],
    ['more-publishing', 'نشر التطبيقات', 'نسخ تطبيق الإدارة والطالب المنشورة']
  ];

  function itemRow(item) {
    return '<div class="row tap" data-act="' + esc(item[0]) + '">' +
      '<div class="main"><div class="title">' + esc(item[1]) + '</div>' +
      '<div class="sub">' + esc(item[2]) + '</div></div>' +
      '<div class="side"><span class="hint-line">›</span></div></div>';
  }

  function screenMore() {
    if (SM.isAssistant()) {
      setView(section('المزيد', empty('حساب المساعد بيفتح الحضور والتحصيل بس.')));
      return;
    }
    var rows = ITEMS.map(itemRow).join('');
    setView('<div class="card" style="padding:12px">' +
      '<div class="chips" style="margin:0"><span class="chip accent">إدارة السنتر</span>' +
      '<span class="chip">' + esc(SM.count(ITEMS.length, 'صفحة واحدة', 'صفحتين', 'صفحات', 'صفحة')) + '</span></div>' +
      '</div>' + section('المزيد', '<div class="rows">' + rows + '</div>'));
  }

  SM.screenMore = screenMore;
})(window.SM = window.SM || {});
