/* devices */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var badge = function () { return SM.badge.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  var TONES = { approved: 'ok', pending: 'warn', revoked: 'bad' };
  var LABELS = { approved: 'مفعّل', pending: 'مستني موافقة', revoked: 'متوقف' };
  var APPS = { manager: 'تطبيق الإدارة', student: 'تطبيق الطالب' };

  function when(iso) {
    if (!iso) { return ''; }
    return String(iso).slice(0, 16).replace('T', ' ');
  }

  function actions(row) {
    var id = esc(row.id);
    if (row.status === 'approved') {
      return '<button class="btn small" type="button" data-act="device-update" data-id="' + id + '">اطلب تحديث</button>' +
        '<button class="btn small" type="button" data-act="device-revoke" data-id="' + id + '">إيقاف</button>';
    }
    return '<button class="btn small primary" type="button" data-act="device-approve" data-id="' + id + '">موافقة</button>';
  }

  function deviceRow(row) {
    return '<div class="row"><div class="main">' +
      '<div class="title">' + esc(row.name || row.key) + '</div>' +
      '<div class="sub">' + esc(APPS[row.app] || row.app || '') +
      (row.version_name ? ' • نسخة ' + esc(row.version_name) : '') + '</div>' +
      '<div class="meta" style="display:flex;gap:5px;margin-top:4px">' +
      badge(LABELS[row.status] || row.status, TONES[row.status] || 'neutral') +
      (row.last_seen ? badge('آخر ظهور ' + when(row.last_seen), 'neutral') : '') +
      '</div></div>' +
      '<div class="side"><div class="pill-row" style="justify-content:flex-end">' + actions(row) + '</div></div></div>';
  }

  function screenDevices() {
    load('/api/manage/devices/', function (data) {
      var rows = data.rows || [];
      var waiting = data.pending || 0;
      var head = '<div class="card" style="padding:10px 12px"><div class="chips" style="margin:0">' +
        '<span class="chip accent">' + esc(rows.length) + ' جهاز</span>' +
        '<span class="chip">' + esc(waiting) + ' مستني موافقة</span></div>' +
        '<p class="small muted" style="margin:8px 0 0">الموبايل مبيقدرش يدخل غير لما توافق عليه من هنا. ' +
        'لما توقف جهاز، مفاتيحه بتتمسح على طول.</p></div>';
      setView(head + section('الأجهزة', rows.length
        ? '<div class="rows">' + rows.map(deviceRow).join('') + '</div>'
        : empty('مفيش أجهزة مسجلة لسه')));
    });
  }

  function afterDevice(status, data, done) {
    if (status !== 200 || !data) { toast('حصلت مشكلة، جرّب تاني'); return; }
    toast(done);
    refreshCurrent();
  }

  function approveDevice(id) {
    send('/api/manage/devices/approve/', { id: Number(id) }, function (status, data) {
      afterDevice(status, data, 'الموبايل اتفعّل');
    });
  }

  function revokeDevice(id) {
    send('/api/manage/devices/revoke/', { id: Number(id) }, function (status, data) {
      afterDevice(status, data, 'الموبايل اتوقف');
    });
  }

  function askUpdate(id) {
    send('/api/manage/devices/update/', { id: Number(id) }, function (status, data) {
      afterDevice(status, data, 'الطلب اتبعت للجهاز');
    });
  }

  SM.screenDevices = screenDevices;
  SM.approveDevice = approveDevice;
  SM.revokeDevice = revokeDevice;
  SM.askUpdate = askUpdate;
})(window.SM = window.SM || {});
