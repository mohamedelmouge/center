/* group-sheet */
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
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var fetchJSON = function () { return SM.fetchJSON.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  // ------------------------------------------------------------ group sheet
  function openGroup(id) {
    show(function () {
      load('/api/manage/groups/' + id + '/', function (data) { renderGroupSheet(id, data); });
    });
  }

  function rosterRow(row) {
    var statusBadge = row.status === 'present' ? badge('حاضر', 'ok')
      : row.status === 'makeup' ? badge('تعويض', 'warn')
      : badge('غايب', 'neutral');
    var payBadge = row.paid === true ? badge('مدفوع', 'ok')
      : row.paid === false ? badge('ناقص اشتراك', 'bad')
      : badge('بالحصة', 'neutral');
    var actions;
    if (row.status) {
      actions = '<button class="btn small" type="button" data-act="del-att" data-id="' + esc(row.record_id) +
        '" data-group="' + esc(row.group_id) + '">حذف</button>';
    } else {
      actions = '<button class="btn small primary" type="button" data-act="mark" data-id="' + esc(row.id) +
        '" data-group="' + esc(row.group_id) + '" data-status="present">حضور</button>' +
        '<button class="btn small" type="button" data-act="mark" data-id="' + esc(row.id) +
        '" data-group="' + esc(row.group_id) + '" data-status="makeup">تعويض</button>';
    }
    var collected = amount(row.collected) > 0 ? badge('تحصيل ' + row.collected.label, 'ok') : '';
    return '<div class="row" id="srow-' + esc(row.id) + '"><div class="main">' +
      '<div class="title">' + esc(row.name) + '</div>' +
      '<div class="sub">كود ' + esc(row.code) + ' • حضور ' + esc(row.attended) + '/' + esc(row.per) + '</div>' +
      '<div class="meta">' + statusBadge + payBadge + collected + '</div>' +
      '</div><div class="side"><div class="actions">' + actions + '</div></div></div>';
  }

  function renderGroupSheet(id, data) {
    var group = data.group || {};
    var rows = data.rows || [];
    state.candidates = data.candidates || [];
    state.sheetGroup = id;
    var stats = data.stats || {};
    var html = subHead('حصة المجموعة');

    html += '<div class="card form">' +
      '<div class="pill-row"><div class="sub-title">' + esc(group.name) + '</div>' +
      '<span class="badge ' + ((stats.total && stats.present >= stats.total) ? 'ok' : 'neutral') + '" id="group-badge">' +
      esc((stats.present || 0) + ' حاضر من ' + (stats.total || 0)) + '</span>' +
      '</div>' +
      '<div class="kv">' +
      cell('المدرس', group.teacher) + cell('الميعاد', group.time) +
      cell('المرحلة والسنة', group.school_label || '—') +
      cell('الأيام', group.days) + cell('سعر الحصة', money(group.session_price)) +
      '</div>' +
      '<div class="hint-line">حصة يوم ' + esc((data.date || {}).label || '') + '</div>' +
      '</div>';

    html += section('الطلاب (' + rows.length + ')',
      rows.length ? '<div class="rows roster" id="roster-rows">' + rows.map(rosterRow).join('') + '</div>'
        : empty('مفيش طلاب في المجموعة دي'), '');

    html += '<button class="btn primary block" type="button" data-act="enroll-open" style="margin-top:10px">+ إضافة طالب للمجموعة</button>';

    setView(html);
  }

  // Adding a student to this class, from the class itself.
  function openEnroll(groupId) {
    var rows = state.candidates || [];
    var html = subHead('إضافة طالب للمجموعة');
    html += '<div class="card">' +
      '<div class="hint-line">اختار الطالب، وهيتضاف للمجموعة دي على طول. اللي في المجموعة بالفعل مش ظاهر هنا.</div>' +
      '</div>';
    html += section('الطلاب اللي مش في المجموعة (' + rows.length + ')',
      rows.length
        ? '<div class="rows">' + rows.map(function (row) {
            return '<div class="row tap" data-act="enroll" data-id="' + esc(row.id) + '" data-group="' + esc(groupId) + '">' +
              '<div class="main"><div class="title">' + esc(row.name) + '</div>' +
              '<div class="sub">كود ' + esc(row.code) + (row.group ? ' • ' + esc(row.group) : '') + '</div></div>' +
              '<div class="side">' +
                (item.can_join === false
                  ? '<span class="badge neutral">مرحلة مختلفة</span>'
                  : '<span class="badge ok">ضم</span>') +
              '</div></div>';
          }).join('') + '</div>'
        : empty('كل الطلاب في المجموعة دي بالفعل'), '');
    setView(html);
  }

  function enrollStudent(groupId, studentId) {
    send('/api/manage/groups/' + groupId + '/enroll/', { student_id: Number(studentId) }, function (code, data) {
      if (code === 200 && data && data.ok) {
        SM.groupsCache = null;
        toast(data.message || 'تم الضم');
        if (data.warning) { toast(data.warning); }
        SM.history.pop();
        openGroup(groupId);
      } else {
        toast((data && data.error) || 'تعذّر ضم الطالب');
      }
    });
  }

  // The sheet's numbers come back with the answer, so the screen is patched in
  // place: no page reload and no scroll jump.
  function patchSheet(groupId, stats, row) {
    var box = $('group-badge');
    if (box && stats) {
      box.textContent = (stats.present || 0) + ' حاضر من ' + (stats.total || 0);
      box.className = 'badge ' + ((stats.total && stats.present >= stats.total) ? 'ok' : 'neutral');
    }
    if (row) {
      var line = $('srow-' + row.id);
      if (line) { line.outerHTML = rosterRow(row); }
    }
    SM.groupsCache = null;
    if (!row) { refreshSheetSilently(groupId); }
  }

  function refreshSheetSilently(groupId) {
    fetchJSON('/api/manage/groups/' + groupId + '/', function (data) {
      var rows = data.rows || [];
      var box = $('roster-rows');
      if (box) { box.innerHTML = rows.map(rosterRow).join(''); }
      var badgeBox = $('group-badge');
      var stats = data.stats || {};
      if (badgeBox) {
        badgeBox.textContent = (stats.present || 0) + ' حاضر من ' + (stats.total || 0);
        badgeBox.className = 'badge ' + ((stats.total && stats.present >= stats.total) ? 'ok' : 'neutral');
      }
    });
  }

  function markAttendance(groupId, studentId, status, button) {
    if (button) { button.disabled = true; }
    send('/api/manage/groups/' + groupId + '/mark/', { student_id: Number(studentId), status: status },
      function (code, data) {
        if (code === 200 && data && data.ok) {
          toast(data.created ? 'تم تسجيل الحضور' : 'مسجل حضور بالفعل النهاردة');
          patchSheet(groupId, data.stats, data.row);
        } else {
          if (button) { button.disabled = false; }
          toast((data && data.error) || 'تعذّر تسجيل الحضور');
        }
      });
  }

  function deleteAttendance(groupId, recordId, button) {
    if (button) { button.disabled = true; }
    send('/api/manage/attendance/' + recordId + '/delete/', {}, function (code, data) {
      if (code === 200) {
        toast((data && data.message) || 'تم الحذف');
        patchSheet(groupId, null, null);
      } else {
        if (button) { button.disabled = false; }
        toast((data && data.error) || 'تعذّر الحذف');
      }
    });
  }

  SM.openGroup = openGroup;
  SM.rosterRow = rosterRow;
  SM.renderGroupSheet = renderGroupSheet;
  SM.openEnroll = openEnroll;
  SM.enrollStudent = enrollStudent;
  SM.patchSheet = patchSheet;
  SM.refreshSheetSilently = refreshSheetSilently;
  SM.markAttendance = markAttendance;
  SM.deleteAttendance = deleteAttendance;
})(window.SM = window.SM || {});
