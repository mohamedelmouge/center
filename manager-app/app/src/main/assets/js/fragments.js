/* fragments */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var count = function () { return SM.count.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };

  // ------------------------------------------------------------- fragments
  function badge(text, tone) {
    return '<span class="badge ' + (tone || 'neutral') + '">' + esc(text) + '</span>';
  }

  function stat(label, value, hint, cls) {
    return '<div class="stat' + (cls ? ' ' + cls : '') + '">' +
      '<div class="label">' + esc(label) + '</div>' +
      '<div class="value" style="font-size:17px">' + esc(value) + '</div>' +
      (hint ? '<div class="hint">' + esc(hint) + '</div>' : '') +
      '</div>';
  }

  function mini(value, label) {
    return '<div class="mini"><div class="v">' + esc(value === undefined || value === null ? 0 : value) + '</div>' +
      '<div class="l">' + esc(label) + '</div></div>';
  }

  function cell(label, value) {
    return '<div class="cell"><div class="k">' + esc(label) + '</div><div class="v">' + esc(value || '—') + '</div></div>';
  }

  function empty(text) { return '<div class="empty">' + esc(text) + '</div>'; }

  function section(title, body, headExtra) {
    return '<div class="section">' +
      '<div class="section-head"><h2>' + esc(title) + '</h2>' + (headExtra || '') + '</div>' +
      '<div class="section-body tight">' + body + '</div>' +
      '</div>';
  }

  function subHead(title) {
    return '<div class="sub-head">' +
      '<button class="back-btn" type="button" data-act="back">' +
      '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg>' +
      'رجوع</button>' +
      '<div class="sub-title">' + esc(title) + '</div>' +
      '</div>';
  }

  function groupTone(group) {
    var total = group.students || 0;
    var present = group.present || 0;
    return (total > 0 && present >= total) ? 'ok' : (present ? 'warn' : 'neutral');
  }

  // "3 / 5" is two numbers around a neutral slash: inside an RTL line the
  // browser would show them swapped, so the count keeps its own direction.
  function groupCount(group) {
    return '<span dir="ltr">' + esc((group.present || 0) + ' / ' + (group.students || 0)) + '</span>';
  }

  function groupRow(group) {
    var line = [group.teacher, group.time, group.days].filter(function (part) { return !!part; }).join(' • ');
    return '<div class="row tap" id="grow-' + esc(group.id) + '" data-act="group" data-id="' + esc(group.id) + '">' +
      '<div class="main"><div class="title">' + esc(group.name) + '</div>' +
      '<div class="sub">' + esc(line || 'من غير مدرس أو ميعاد') + '</div></div>' +
      '<div class="side"><span class="badge ' + groupTone(group) + '">' + groupCount(group) + '</span></div>' +
      '</div>';
  }

  // After a scan or a mark the row updates in place: no reload, no re-render.
  function patchGroupRow(group) {
    var row = $('grow-' + group.id);
    if (!row) { return; }
    var box = row.querySelector('.side .badge');
    if (box) {
      box.className = 'badge ' + groupTone(group);
      box.innerHTML = groupCount(group);
    }
  }

  function studentRow(row) {
    var pay = row.paid === true ? badge('مدفوع', 'ok')
      : row.paid === false ? badge('ناقص', 'bad')
      : badge('بالحصة', 'neutral');
    return '<div class="row tap" data-act="student" data-id="' + esc(row.id) + '">' +
      '<div class="main"><div class="title">' + esc(row.name) + '</div>' +
      '<div class="sub">كود ' + esc(row.code) + (row.group ? ' • ' + esc(row.group) : ' • من غير مجموعة') +
      (row.school_label ? ' • ' + esc(row.school_label) : '') + '</div></div>' +
      '<div class="side"><div class="pill-row" style="justify-content:flex-end">' + pay +
      '<span class="hint-line">' + esc(row.attended) + '/' + esc(row.per) + '</span></div></div>' +
      '</div>';
  }

  SM.badge = badge;
  SM.stat = stat;
  SM.mini = mini;
  SM.cell = cell;
  SM.empty = empty;
  SM.section = section;
  SM.subHead = subHead;
  SM.groupTone = groupTone;
  SM.groupCount = groupCount;
  SM.groupRow = groupRow;
  SM.patchGroupRow = patchGroupRow;
  SM.studentRow = studentRow;
})(window.SM = window.SM || {});
