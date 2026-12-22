/* students */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var amount = function () { return SM.amount.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var badge = function () { return SM.badge.apply(this, arguments); };
  var cell = function () { return SM.cell.apply(this, arguments); };
  var count = function () { return SM.count.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var fetchJSON = function () { return SM.fetchJSON.apply(this, arguments); };
  var groupRow = function () { return SM.groupRow.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var studentRow = function () { return SM.studentRow.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  // ---------------------------------------------------------------- students
  function screenStudents() {
    var path = '/api/manage/students/';
    if (state.query) { path += '?q=' + encodeURIComponent(state.query); }
    load(path, function (data) {
      var rows = data.rows || [];
      var html = '';

      html += '<div class="card form">' +
        '<div class="scan">' +
        '<input id="student-q" type="text" placeholder="اسم الطالب أو الكود أو الموبايل" autocomplete="off" value="' + esc(state.query) + '">' +
        '<button class="btn" id="student-search" type="button">بحث</button>' +
        '</div>' +
        '<div class="actions-row">' +
        '<button class="btn primary" type="button" data-act="new-student">+ طالب جديد</button>' +
        '</div>' +
        '<div class="hint-line">' + esc(count(rows.length, 'طالب واحد', 'طالبين', 'طلاب', 'طالب')) +
        (state.query ? ' في نتيجة البحث' : '') + ' • إجمالي ' + esc(data.total) + '</div>' +
        '</div>';

      html += section('الطلاب', rows.length
        ? '<div class="rows">' + rows.map(studentRow).join('') + '</div>'
        : empty(state.query ? 'مفيش طالب بالاسم أو الكود ده' : 'مفيش طلاب مسجلين لسه'), '');

      setView(html);

      // The classes sit on the same screen as the students: this is the admin
      // view of the center, a list of the groups and a list of the students.
      fetchJSON('/api/manage/groups/', function (groupsData) {
        var groups = (groupsData && groupsData.groups) || [];
        if (!groups.length || !$('student-q')) { return; }   // the screen moved on
        var holder = document.createElement('div');
        holder.innerHTML = section('المجموعات (' + groups.length + ')',
          '<div class="hint-line" style="padding:6px 10px">دوس على أي مجموعة عشان تضيف طالب أو تسجّل حضور.</div>' +
          '<div class="rows">' + groups.map(groupRow).join('') + '</div>', '');
        $('view').appendChild(holder);
      });

      var input = $('student-q');
      var timer = null;
      function search() {
        state.query = String(input.value || '').trim();
        refreshCurrent();
      }
      $('student-search').onclick = search;
      input.onkeydown = function (event) {
        if (event.key === 'Enter' || event.keyCode === 13) { event.preventDefault(); search(); }
      };
      input.oninput = function () {
        window.clearTimeout(timer);
        timer = window.setTimeout(function () {
          if (String(input.value || '').trim() === state.query) { return; }
          state.query = String(input.value || '').trim();
          refreshCurrent();
        }, 450);
      };
    });
  }

  function openStudent(id) {
    show(function () {
      load('/api/manage/students/' + id + '/', function (data) { renderStudent(id, data); });
    });
  }

  function subjectNames(student) {
    var rows = student.subjects || [];
    if (!rows.length) { return student.group || 'من غير مواد'; }
    return rows.map(function (row) { return row.name; }).join('، ');
  }

  function subjectList(student) {
    var rows = student.subjects || [];
    if (!rows.length) { return empty('الطالب مش متسجل في أي مادة'); }
    return '<div class="rows">' + rows.map(function (row) {
      var paid = row.paid === null
        ? badge('بالحصة', 'neutral')
        : (row.paid ? badge('مدفوع', 'ok') : badge('غير مدفوع', 'bad'));
      return '<div class="row"><div class="main">' +
        '<div class="title">' + esc(row.name) + (row.main ? ' <span class="sub">(الأساسية)</span>' : '') + '</div>' +
        '<div class="sub">اشتراك الشهر ' + esc(money(row.due)) + ' • ' + esc(row.per) + ' حصة</div>' +
        '<div class="meta" style="margin-top:4px">' + paid + '</div></div>' +
        '<div class="side">' +
        (student.pay_type === 'month' && row.paid === false
          ? '<button class="btn small primary" type="button" data-act="collect" data-id="' + esc(student.id) +
            '" data-group="' + esc(row.id) + '">تحصيل</button>'
          : '') +
        '</div></div>';
    }).join('') + '</div>';
  }

  function renderStudent(id, data) {
    var student = data.student || {};
    var payments = data.payments || [];
    var records = data.attendance || [];
    var month = data.month || {};
    var html = subHead('ملف الطالب');

    html += '<div class="card form">' +
      '<div class="pill-row"><div class="sub-title">' + esc(student.name) + '</div>' +
      badge('كود ' + student.code, 'neutral') +
      (student.active ? '' : badge('موقوف', 'bad')) +
      '</div>' +
      '<div class="kv">' +
      cell('المواد', subjectNames(student)) +
      cell('المدرس', student.teacher) +
      cell('نوع الدفع', student.pay_label) +
      cell('موبايل الطالب', student.phone) +
      cell('موبايل ولي الأمر', student.guardian_phone) +
      cell('مدفوع حتى', student.paid_through_label || 'لا') +
      cell('المرحلة والسنة', student.school_label || '—') +
      '</div>' +
      '<div class="divider"></div>' +
      '<div class="kv">' +
      cell('حضور ' + month.label, esc(student.attended) + ' من ' + esc(student.per)) +
      cell('الباقي', String(student.remaining)) +
      cell('اشتراك الشهر', money(student.due_total || student.monthly_fee)) +
      cell('إجمالي المدفوع', money(data.paid_total)) +
      '</div>' +
      '</div>';

    html += section('المواد والاشتراك', subjectList(student));

    html += '<div class="actions-row">' +
      (student.pay_type === 'month'
        ? '<button class="btn primary" type="button" data-act="collect" data-id="' + esc(student.id) + '">تحصيل اشتراك ' + esc(month.label) + '</button>'
        : '') +
      '<button class="btn" type="button" data-act="pay-add" data-id="' + esc(student.id) + '">تسجيل دفعة</button>' +
      '<button class="btn" type="button" data-act="edit-student" data-id="' + esc(student.id) + '">تعديل البيانات</button>' +
      '</div>';

    html += section('آخر المدفوعات', payments.length
      ? '<div class="rows">' + payments.map(function (row) {
          return '<div class="row"><div class="main"><div class="title">' + esc(row.kind_label) + '</div>' +
            '<div class="sub">' + esc((row.date || {}).label) + (row.note ? ' • ' + esc(row.note) : '') + '</div></div>' +
            '<div class="side"><div class="amount">' + esc(money(row.amount)) + '</div></div></div>';
        }).join('') + '</div>'
      : empty('مفيش مدفوعات مسجلة'), '');

    html += section('آخر الحضور', records.length
      ? '<div class="rows">' + records.map(function (row) {
          return '<div class="row"><div class="main"><div class="title">' + esc((row.date || {}).label) + '</div>' +
            '<div class="sub">' + esc(row.group || '—') + (row.time ? ' • ' + esc(row.time) : '') + '</div></div>' +
            '<div class="side">' + badge(row.status_label, row.status === 'makeup' ? 'warn' : 'ok') + '</div></div>';
        }).join('') + '</div>'
      : empty('مفيش حضور مسجل'), '');

    setView(html);
  }

  function collectMonth(studentId, groupId, button) {
    if (button) { button.disabled = true; }
    var payload = { student_id: Number(studentId) };
    if (groupId) { payload.group_id = Number(groupId); }
    send('/api/manage/payments/collect/', payload, function (code, data) {
      if (code === 200 && data && data.ok) {
        toast(data.message || 'تم التحصيل');
        SM.groupsCache = null;
        refreshCurrent();
      } else {
        if (button) { button.disabled = false; }
        toast((data && data.error) || 'تعذّر التحصيل');
      }
    });
  }

  SM.screenStudents = screenStudents;
  SM.openStudent = openStudent;
  SM.subjectNames = subjectNames;
  SM.subjectList = subjectList;
  SM.renderStudent = renderStudent;
  SM.collectMonth = collectMonth;
})(window.SM = window.SM || {});
