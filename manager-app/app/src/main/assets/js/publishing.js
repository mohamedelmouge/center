/* publishing */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var badge = function () { return SM.badge.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };

  var NAMES = { manager: 'تطبيق الإدارة', student: 'تطبيق الطالب' };

  function size(bytes) {
    var mb = (Number(bytes) || 0) / (1024 * 1024);
    return mb >= 1 ? mb.toFixed(1) + ' ميجا' : Math.max(1, Math.round(mb * 1024)) + ' كيلو';
  }

  function card(which, data) {
    var row = data || {};
    var line = row.published
      ? badge('نسخة ' + esc(row.version_name || row.version_code), 'ok') +
        '<div class="sub" style="margin-top:4px">' + esc(size(row.size)) + ' • رقم ' + esc(row.version_code) + '</div>'
      : badge('مفيش نسخة منشورة', 'warn');
    return '<div class="row"><div class="main"><div class="title">' + esc(NAMES[which]) + '</div>' +
      '<div class="meta" style="display:flex;gap:5px;margin-top:4px">' + line + '</div></div></div>';
  }

  function screenPublishing() {
    load('/api/manage/releases/', function (data) {
      var body = '<div class="rows">' + card('manager', data.manager) + card('student', data.student) + '</div>';
      var note = '<div class="card" style="padding:10px 12px"><p class="small muted" style="margin:0">' +
        'رفع نسخة جديدة بيتم من صفحة «التطبيقات» في البرنامج على اللابتوب، لأن الملف نفسه هناك. ' +
        'من هنا بتشوف المنشور، وبتطلب من جهاز معيّن يحدّث نفسه من شاشة «الأجهزة».</p></div>';
      setView(note + section('التطبيقات المنشورة', body));
    });
  }

  SM.screenPublishing = screenPublishing;
})(window.SM = window.SM || {});
