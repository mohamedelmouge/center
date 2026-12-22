/* assistant */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var badge = function () { return SM.badge.apply(this, arguments); };
  var deviceName = function () { return SM.deviceName.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var mini = function () { return SM.mini.apply(this, arguments); };
  var screenHome = function () { return SM.screenHome.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var sessionEnded = function () { return SM.sessionEnded.apply(this, arguments); };
  var setTab = function () { return SM.setTab.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var show = function () { return SM.show.apply(this, arguments); };
  var stat = function () { return SM.stat.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  // ---------------------------------------------- the assistant's own attendance
  /* Two buttons on his home screen. The server stamps the time and owns the
     row, so a phone with the wrong clock cannot move his day. */
  function shiftCardHTML(shift, month) {
    var state = shift.state || 'none';
    var line = state === 'in'
      ? 'حضورك اتسجل النهاردة الساعة ' + esc(shift.open_since)
      : state === 'out'
        ? 'خلصت النهاردة — ' + esc(shift.hours_text || '0') + ' ساعة. لو رجعت تاني اضغط حضور.'
        : 'لسه مسجلتش حضور النهاردة.';
    var html = '<div class="card form">' +
      '<div class="field-label">حضوري النهاردة</div>' +
      '<div class="hint-line" style="font-size:14px">' + line + '</div>' +
      '<div class="grid-2" style="margin-top:10px">' +
      '<button class="btn block' + (state === 'in' ? '' : ' primary') + '" type="button" data-act="shift-in"' +
      (state === 'in' ? ' disabled' : '') + '>تسجيل حضور</button>' +
      '<button class="btn block' + (state === 'in' ? ' primary' : '') + '" type="button" data-act="shift-out"' +
      (state === 'in' ? '' : ' disabled') + '>تسجيل انصراف</button>' +
      '</div>' +
      '<div id="shift-msg"></div>' +
      '<div class="grid-3" style="margin-top:10px">' +
      mini(month.days || 0, 'يوم حضور') +
      mini(month.hours_text || '0', 'ساعة') +
      mini(month.avg_in || '—', 'متوسط الحضور') +
      '</div>' +
      (month.late_days
        ? '<div class="hint-line">متأخر في ' + esc(month.late_days) + ' يوم' +
          (month.late_avg ? ' بمتوسط ' + esc(month.late_avg) + ' دقيقة' : '') + '</div>'
        : '') +
      '</div>';
    return html;
  }

  function doShift(kind) {
    var msg = $('shift-msg');
    if (msg) { msg.innerHTML = '<div class="hint-line">بنسجّل…</div>'; }
    api('/api/manage/assistant/' + kind + '/', { method: 'POST', body: { device: deviceName() } },
      function (err, status, data) {
        if (err) { toast('التسجيل محتاج نت — جرّب لما الشبكة ترجع'); if (msg) { msg.innerHTML = ''; } return; }
        if (status === 401) { sessionEnded(); return; }
        if (status !== 200 || !data) {
          toast((data && data.error) || 'تعذّر التسجيل');
          if (msg) { msg.innerHTML = ''; }
          return;
        }
        toast(data.message || 'تم');
        SM.history = [];
        setTab('home');
        screenHome();
      });
  }

  /* The manager's list: who is in today, and each one's month. */
  function assistantsCardHTML(rows) {
    if (!rows || !rows.length) { return ''; }
    var body = rows.map(function (row) {
      var t = row.today || {};
      var m = row.month || {};
      var pill = t.state === 'in' ? badge('داخل من ' + t.open_since, 'ok')
        : t.state === 'out' ? badge('خرج ' + t.out, 'neutral')
          : badge('لسه مسجلش', 'warn');
      return '<div class="row tap" data-act="assistant" data-id="' + esc(row.id) + '">' +
        '<div class="main"><div class="title">' + esc(row.name) + '</div>' +
        '<div class="sub">' + esc(m.days || 0) + ' يوم الشهر ده · ' + esc(m.hours_text || '0') + ' ساعة</div></div>' +
        '<div class="side"><div class="pill-row" style="justify-content:flex-end">' + pill + '</div></div>' +
        '</div>';
    }).join('');
    return section('المساعدين النهاردة', '<div class="rows">' + body + '</div>',
      '<button class="btn small" type="button" data-act="assistants">الكل</button>');
  }

  function screenAssistants() {
    load('/api/manage/assistants/', function (data) {
      var rows = data.assistants || [];
      var month = data.month || {};
      var html = subHead('حضور المساعدين') +
        '<div class="chips"><span class="chip accent">' + esc(month.label || '') + '</span></div>';
      html += assistantsCardHTML(rows) || '<div class="card">' + empty('مفيش حسابات مساعدين. اعمل واحد من صفحة الحسابات على المتصفح.') + '</div>';
      html += section('إزاي بيتسجل', '<div class="hint-line">المساعد بيدخل بحسابه ويضغط «تسجيل حضور» و«تسجيل انصراف». ' +
        'في آخر كل شهر بيوصلك إشعار بملخص الشهر في تبويب الإشعارات.</div>');
      setView(html);
    });
  }

  function openAssistant(id) {
    show(function () {
      load('/api/manage/assistants/' + id + '/', function (data) {
        var m = data.month || {};
        var log = data.log || [];
        var html = subHead((data.assistant || {}).name || 'مساعد') +
          '<div class="chips"><span class="chip accent">' + esc(m.label || '') + '</span>' +
          (m.shift_start ? '<span class="chip">بداية الشغل ' + esc(m.shift_start) + '</span>' : '') +
          '</div>' +
          '<div class="grid-2">' +
          stat('أيام الحضور', String(m.days || 0)) +
          stat('إجمالي الساعات', m.hours_text || '0') +
          stat('متوسط الحضور', m.avg_in || '—') +
          stat('التأخير', m.late_days ? m.late_days + ' يوم' : '—', m.late_avg ? 'متوسط ' + m.late_avg + ' دقيقة' : '') +
          '</div>' +
          (m.missing ? '<div class="alert warn">' + esc(m.missing) + ' يوم من غير انصراف — بيتحسب صفر ساعات.</div>' : '') +
          section('السجل', log.length
            ? '<div class="rows">' + log.map(function (row) {
                return '<div class="row"><div class="main">' +
                  '<div class="title" style="font-weight:600">' + esc(row.weekday) + ' ' + esc(row.date_label) + '</div>' +
                  '<div class="sub">حضور ' + esc(row.in) + (row.out ? ' · انصراف ' + esc(row.out) : ' · من غير انصراف') + '</div>' +
                  '</div><div class="side"><div class="pill-row" style="justify-content:flex-end">' +
                  badge(row.open ? 'مفتوح' : row.hours_text + ' ساعة', row.open ? 'warn' : 'ok') +
                  '</div></div></div>';
              }).join('') + '</div>'
            : empty('مفيش حضور في الشهر ده'));
        setView(html);
      });
    });
  }

  SM.shiftCardHTML = shiftCardHTML;
  SM.doShift = doShift;
  SM.assistantsCardHTML = assistantsCardHTML;
  SM.screenAssistants = screenAssistants;
  SM.openAssistant = openAssistant;
})(window.SM = window.SM || {});
