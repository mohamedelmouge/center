/* settings */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var fetchJSON = function () { return SM.fetchJSON.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  var FIELDS = [
    ['name', 'اسم السنتر'],
    ['owner', 'اسم المدير'],
    ['currency', 'العملة'],
    ['phone_code', 'كود الدولة للموبايل'],
    ['api_base', 'عنوان السيرفر (اختياري)']
  ];

  function field(pair, center) {
    var key = pair[0];
    var ltr = key === 'phone_code' || key === 'api_base';
    return '<label class="field"><span class="field-label">' + esc(pair[1]) + '</span>' +
      '<input id="set-' + esc(key) + '" type="text" value="' + esc(center[key] || '') + '"' +
      (ltr ? ' dir="ltr"' : '') + '></label>';
  }

  function stageRow(stage) {
    return '<div class="row"><div class="main"><div class="title">' + esc(stage.name) + '</div></div>' +
      '<div class="side"><button class="btn small" type="button" data-act="stage-delete" data-id="' +
      esc(stage.id) + '">حذف</button></div></div>';
  }

  function screenSettings() {
    load('/api/manage/settings/', function (data) {
      var center = data.center || {};
      var stages = data.stages || [];
      var counts = data.counts || {};
      var html = '<div class="card form">' + FIELDS.map(function (pair) { return field(pair, center); }).join('') +
        '<button class="btn primary block" type="button" data-act="settings-save">حفظ</button></div>';
      html += '<div class="card" style="padding:10px 12px"><div class="chips" style="margin:0">' +
        '<span class="chip accent">' + esc(counts.students || 0) + ' طالب</span>' +
        '<span class="chip">' + esc(counts.groups || 0) + ' مجموعة</span>' +
        '<span class="chip">' + esc(counts.teachers || 0) + ' مدرس</span></div></div>';
      html += section('المراحل', (stages.length
        ? '<div class="rows">' + stages.map(stageRow).join('') + '</div>'
        : empty('مفيش مراحل')) +
        '<div class="pill-row" style="margin-top:8px">' +
        '<input id="stage-name" type="text" placeholder="مرحلة جديدة" style="flex:1">' +
        '<button class="btn small primary" type="button" data-act="stage-add">أضف</button></div>');
      html += '<div class="card" style="padding:10px 12px"><p class="small muted" style="margin:0">' +
        'النسخ الاحتياطي والبيانات التجريبية ومسح البيانات في صفحة الإعدادات على اللابتوب، ' +
        'عشان الملفات والنسخة الكاملة تكون في مكان واحد.</p></div>';
      setView(html);
    });
  }

  function saveSettings() {
    var body = {};
    FIELDS.forEach(function (pair) {
      var input = $('set-' + pair[0]);
      if (input) { body[pair[0]] = String(input.value || '').trim(); }
    });
    send('/api/manage/settings/save/', body, function (status, data) {
      if (status !== 200 || !data) { toast((data && data.error) || 'ماحفظش'); return; }
      toast('اتحفظ');
      refreshCurrent();
    });
  }

  function addStage() {
    var input = $('stage-name');
    var name = String((input || {}).value || '').trim();
    if (!name) { toast('اكتب اسم المرحلة'); return; }
    send('/api/manage/settings/stage/', { name: name }, function (status, data) {
      if (status !== 200 || !data) { toast((data && data.error) || 'مضافتش'); return; }
      toast('المرحلة اتضافت');
      refreshCurrent();
    });
  }

  function deleteStage(id) {
    send('/api/manage/settings/stage/delete/', { id: Number(id) }, function (status, data) {
      if (status !== 200 || !data) { toast('مش قادر أحذف المرحلة'); return; }
      toast('المرحلة اتحذفت');
      refreshCurrent();
    });
  }

  SM.screenSettings = screenSettings;
  SM.saveSettings = saveSettings;
  SM.addStage = addStage;
  SM.deleteStage = deleteStage;
})(window.SM = window.SM || {});
