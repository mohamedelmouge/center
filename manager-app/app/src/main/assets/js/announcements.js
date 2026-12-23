/* announcements */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var badge = function () { return SM.badge.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var ensureGroups = function () { return SM.ensureGroups.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var fetchJSON = function () { return SM.fetchJSON.apply(this, arguments); };
  var goBack = function () { return SM.goBack.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  var AUDIENCES = [
    ['center', 'كل السنتر'],
    ['group', 'مجموعة'],
    ['parents', 'أولياء أمور مجموعة'],
    ['student', 'طالب']
  ];
  var STATUS = { published: ['منشور', 'ok'], draft: ['مسودة', 'neutral'], stopped: ['متوقف', 'bad'] };

  function audienceLabel(row) {
    for (var i = 0; i < AUDIENCES.length; i++) {
      if (AUDIENCES[i][0] === row.audience) { return AUDIENCES[i][1]; }
    }
    return row.audience || 'كل السنتر';
  }

  function announcementRow(row) {
    var state = STATUS[row.status] || ['مسودة', 'neutral'];
    return '<div class="row tap" data-act="ann-edit" data-id="' + esc(row.id) + '">' +
      '<div class="main"><div class="title">' + esc(row.title) + '</div>' +
      '<div class="sub">' + esc(audienceLabel(row)) + ' • ' + esc(row.readers || 0) + ' قرأوه</div>' +
      '<div class="meta" style="display:flex;gap:5px;margin-top:4px">' +
      badge(state[0], state[1]) + '</div></div>' +
      '<div class="side"><div class="pill-row" style="justify-content:flex-end">' +
      '<button class="btn small" type="button" data-act="ann-readers" data-id="' + esc(row.id) + '">مين قرأ</button>' +
      (row.status === 'published'
        ? '<button class="btn small" type="button" data-act="ann-stop" data-id="' + esc(row.id) + '">إيقاف</button>'
        : '') + '</div></div></div>';
  }

  // The list the screen just painted, so tapping a row opens it without a
  // second round trip to the server.
  var shown = [];

  function screenAnnouncements() {
    load('/api/manage/announcements/', function (data) {
      var rows = data.rows || [];
      shown = rows;
      var head = '<div class="card" style="padding:10px 12px">' +
        '<button class="btn primary block" type="button" data-act="ann-new">إعلان جديد</button>' +
        '<p class="small muted" style="margin:8px 0 0">الإعلان بيوصل للموبايلات، وبيفضل موجود حتى بعد ما الإشعار يتشال.</p></div>';
      setView(head + section('الإعلانات (' + rows.length + ')', rows.length
        ? '<div class="rows">' + rows.map(announcementRow).join('') + '</div>'
        : empty('مفيش إعلانات لسه')));
    });
  }

  function audienceOptions(row) {
    var current = (row && row.audience) || 'center';
    return AUDIENCES.map(function (pair) {
      return '<option value="' + esc(pair[0]) + '"' + (pair[0] === current ? ' selected' : '') + '>' +
        esc(pair[1]) + '</option>';
    }).join('');
  }

  function groupOptions(groups, row) {
    var current = row && row.group_id ? String(row.group_id) : '';
    return '<option value="">— اختار المجموعة —</option>' + groups.map(function (group) {
      return '<option value="' + esc(group.id) + '"' + (String(group.id) === current ? ' selected' : '') + '>' +
        esc(group.name) + '</option>';
    }).join('');
  }

  function openAnnouncementForm(row) {
    ensureGroups(function (groups) {
      var editing = row && row.id;
      var html = subHead(editing ? 'تعديل إعلان' : 'إعلان جديد');
      html += '<div class="card form">' +
        '<label class="field"><span class="field-label">العنوان</span>' +
        '<input id="ann-title" type="text" maxlength="160" value="' + esc((row && row.title) || '') + '"></label>' +
        '<label class="field"><span class="field-label">النص</span>' +
        '<textarea id="ann-body" rows="4" maxlength="2000">' + esc((row && row.body) || '') + '</textarea></label>' +
        '<label class="field"><span class="field-label">لمين</span>' +
        '<select id="ann-audience">' + audienceOptions(row) + '</select></label>' +
        '<label class="field"><span class="field-label">المجموعة (لو الإعلان لمجموعة)</span>' +
        '<select id="ann-group">' + groupOptions(groups, row) + '</select></label>' +
        '<button class="btn primary block" type="button" data-act="ann-save" data-id="' + esc(editing || '') + '">' +
        (editing ? 'حفظ' : 'انشر') + '</button>' +
        '</div>';
      setView(html);
    });
  }

  function saveAnnouncement(id) {
    var body = {
      title: String(($('ann-title') || {}).value || '').trim(),
      body: String(($('ann-body') || {}).value || '').trim(),
      audience: String(($('ann-audience') || {}).value || 'center'),
      group_id: Number(($('ann-group') || {}).value || 0) || null,
      publish: true
    };
    if (!body.title) { toast('اكتب عنوان الإعلان'); return; }
    if (id) { body.id = Number(id); }
    send('/api/manage/announcements/save/', body, function (status, data) {
      if (status !== 200 || !data) { toast((data && data.error) || 'الإعلان ماحصلش'); return; }
      toast('الإعلان اتحفظ');
      goBack();
      refreshCurrent();
    });
  }

  function stopAnnouncement(id) {
    send('/api/manage/announcements/stop/', { id: Number(id) }, function (status, data) {
      if (status !== 200 || !data) { toast('مش قادر أوقف الإعلان'); return; }
      toast('الإعلان اتوقف');
      refreshCurrent();
    });
  }

  function openReaders(id) {
    fetchJSON('/api/manage/announcements/readers/?id=' + encodeURIComponent(id), function (data) {
      var row = data.announcement || {};
      var readers = row.reader_rows || [];
      var html = subHead('مين قرأ: ' + (row.title || ''));
      html += section('قرأوه (' + readers.length + ')', readers.length
        ? '<div class="rows">' + readers.map(function (one) {
            return '<div class="row"><div class="main"><div class="title">' + esc(one.name) + '</div>' +
              '<div class="sub" dir="ltr">' + esc(String(one.at || '').slice(0, 16).replace('T', ' ')) + '</div></div></div>';
          }).join('') + '</div>'
        : empty('لسه محدش قرأه'));
      setView(html);
    });
  }

  function openAnnouncementEdit(id) {
    for (var i = 0; i < shown.length; i++) {
      if (String(shown[i].id) === String(id)) { openAnnouncementForm(shown[i]); return; }
    }
    openAnnouncementForm(null);
  }

  SM.screenAnnouncements = screenAnnouncements;
  SM.openAnnouncementEdit = openAnnouncementEdit;
  SM.openAnnouncementForm = openAnnouncementForm;
  SM.saveAnnouncement = saveAnnouncement;
  SM.stopAnnouncement = stopAnnouncement;
  SM.openReaders = openReaders;
})(window.SM = window.SM || {});
