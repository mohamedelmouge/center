/* views */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var count = function () { return SM.count.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var openTab = function () { return SM.openTab.apply(this, arguments); };
  var score = function () { return SM.score.apply(this, arguments); };
  var videoCard = function () { return SM.videoCard.apply(this, arguments); };

  // ------------------------------------------------------------------ views
  function demoBanner(data) {
    return data.center && data.center.demo
      ? '<div class="alert warn">البيانات المعروضة تجريبية (Sample)</div>'
      : '';
  }

  function row(title, sub, side) {
    return '<div class="row"><div class="main"><div class="title">' + title + '</div>' +
      (sub ? '<div class="sub">' + sub + '</div>' : '') + '</div>' +
      '<div class="side">' + side + '</div></div>';
  }

  function empty(text) { return '<div class="empty">' + esc(text) + '</div>'; }

  function subjectRows(subjects) {
    return (subjects || []).map(function (item) {
      var badge = item.paid === null
        ? '<span class="badge neutral">بالحصة</span>'
        : (item.paid ? '<span class="badge ok">مدفوع</span>' : '<span class="badge bad">غير مدفوع</span>');
      return row(esc(item.name), 'اشتراك الشهر ' + esc(money(item.due)) +
        (item.per ? ' • ' + esc(item.attended) + ' من ' + esc(item.per) + ' حصة' : ''), badge);
    }).join('');
  }

  function renderHome(data) {
    var month = data.month || {};
    var student = data.student || {};
    var payBlock;
    if (month.paid === null) {
      payBlock = '<div class="stat"><div class="label">طريقة الدفع</div>' +
        '<div class="value" style="font-size:15px"><span class="badge neutral">بالحصة</span></div>' +
        '<div class="hint">بتدفع ' + esc(money(student.session_price)) + ' مع كل حصة</div></div>';
    } else {
      payBlock = '<div class="stat"><div class="label">اشتراك ' + esc(month.label) + '</div>' +
        '<div class="value" style="font-size:15px">' +
        (month.paid ? '<span class="badge ok">مدفوع</span>' : '<span class="badge bad">غير مدفوع</span>') +
        '</div><div class="hint">' +
        (month.paid_through_label ? 'مدفوع حتى ' + esc(month.paid_through_label) : 'مفيش اشتراك مسجل') +
        '</div></div>';
    }

    var videos = data.videos || [];
    var videosBlock = videos.length
      ? '<div class="section"><div class="section-head"><h2>فيديوهات</h2>' +
        '<button class="btn small" type="button" data-go="videos">كل الفيديوهات' +
        (data.videos_count > videos.length ? ' (' + esc(data.videos_count) + ')' : '') + '</button></div>' +
        '<div class="section-body tight"><div class="rows">' + videos.map(videoCard).join('') + '</div></div></div>'
      : '';

    var grades = (data.grades || []).map(function (g) {
      return row(esc(g.title), esc(g.date.label), '<span class="amount">' + esc(score(g.score)) + ' من ' + esc(score(g.max)) + '</span>' +
        ' <span class="badge ' + (g.percent >= 50 ? 'ok' : 'bad') + '">' + esc(g.percent) + '%</span>');
    }).join('');

    var attendance = (data.attendance || []).map(function (a) {
      return row(esc(a.date.label), esc(a.group || ''),
        a.status === 'makeup' ? '<span class="badge warn">' + esc(a.status_label) + '</span>'
          : '<span class="badge ok">' + esc(a.status_label) + '</span>');
    }).join('');

    var payments = (data.payments || []).map(function (p) {
      return row(esc(p.date.label), esc(p.kind_label) + (p.note ? ' — ' + esc(p.note) : ''),
        '<span class="amount">' + esc(money(p.amount)) + '</span>');
    }).join('');

    var subjects = month.subjects || student.subjects || [];
    var subjectLine = subjects.length
      ? subjects.map(function (row) { return row.name; }).join('، ')
      : student.group;
    if (subjects.length) {
      payBlock = '<div class="stat"><div class="label">اشتراك ' + esc(month.label) + '</div>' +
        '<div class="value" style="font-size:14px">' +
        (month.unpaid_count ? '<span class="badge bad">' + esc(month.unpaid_count) + ' مادة مش مدفوعة</span>'
          : '<span class="badge ok">كله مدفوع</span>') +
        '</div><div class="hint">' + esc(subjects.length) + ' مادة، كل واحدة باشتراكها</div></div>';
    }

    var kv = [
      ['رقم الطالب', student.code], ['المواد', subjectLine],
      ['المرحلة', student.stage], ['المدرس', student.teacher], ['ميعاد الحصة', student.time],
      ['أيام الحصة', student.days], ['الحصة الجاية', data.next_session && data.next_session.label]
    ].map(function (pair) {
      return '<div class="cell"><div class="k">' + esc(pair[0]) + '</div>' +
        '<div class="v">' + esc(pair[1] || '—') + '</div></div>';
    }).join('');

    $('view').innerHTML = demoBanner(data) +
      '<div class="grid-2">' +
        '<div class="stat primary"><div class="label">حصصي المتبقية في ' + esc(month.label) + '</div>' +
          '<div class="value">' + esc(month.remaining) + ' من ' + esc(month.per_month) + '</div>' +
          '<div class="hint">حضرت ' + esc(month.attended) + ' حصة الشهر ده</div></div>' +
        payBlock +
        '<div class="stat"><div class="label">متوسط درجاتي</div>' +
          '<div class="value">' + (data.average === null ? '—' : esc(data.average) + '%') + '</div>' +
          '<div class="hint">' + esc((data.grades || []).length) + ' من آخر الدرجات</div></div>' +
        '<div class="stat"><div class="label">دفعت الشهر ده</div>' +
          '<div class="value" style="font-size:17px">' + esc(money(month.month_total)) + '</div>' +
          '<div class="hint">إجمالي كل المدفوع ' + esc(money(month.paid_total)) + '</div></div>' +
      '</div>' +
      videosBlock +
      '<div class="section"><div class="section-head"><h2>المواد والاشتراك</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (subjectRows(subjects) || empty('مش متسجل في مواد')) +
        '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>بياناتي</h2></div>' +
        '<div class="section-body"><div class="kv">' + kv + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>آخر الدرجات</h2>' +
        '<button class="btn small" type="button" data-go="grades">كل الدرجات</button></div>' +
        '<div class="section-body tight"><div class="rows">' + (grades || empty('مفيش درجات مسجلة لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>آخر حضور</h2>' +
        '<button class="btn small" type="button" data-go="attendance">كل الحضور</button></div>' +
        '<div class="section-body tight"><div class="rows">' + (attendance || empty('مفيش حضور مسجل لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>آخر المدفوعات</h2>' +
        '<button class="btn small" type="button" data-go="payments">كل المدفوعات</button></div>' +
        '<div class="section-body tight"><div class="rows">' + (payments || empty('مفيش مدفوعات مسجلة لسه')) + '</div></div></div>';
    bindGo();
  }

  function renderAttendance(data) {
    var month = data.month || {};
    var months = (data.months || []).map(function (m) {
      return row(esc(m.label), esc(m.makeup ? 'منها ' + m.makeup + ' تعويض' : ''),
        '<span class="amount">' + esc(count(m.count, 'حصة واحدة', 'حصتان', 'حصص', 'حصة')) + '</span>');
    }).join('');
    var records = (data.records || []).map(function (a) {
      return row(esc(a.date.label), esc(a.group || '') + (a.time ? ' — ' + esc(a.time) : ''),
        a.status === 'makeup' ? '<span class="badge warn">' + esc(a.status_label) + '</span>'
          : '<span class="badge ok">' + esc(a.status_label) + '</span>');
    }).join('');

    $('view').innerHTML = demoBanner(data) +
      '<div class="grid-2">' +
        '<div class="stat primary"><div class="label">المتبقي في ' + esc(month.label) + '</div>' +
          '<div class="value">' + esc(month.remaining) + ' من ' + esc(month.per_month) + '</div></div>' +
        '<div class="stat"><div class="label">حضرت الشهر ده</div>' +
          '<div class="value">' + esc(month.attended) + '</div></div>' +
      '</div>' +
      '<div class="section"><div class="section-head"><h2>الحضور بالشهر</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (months || empty('مفيش حضور مسجل لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>كل السجلات</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (records || empty('مفيش حضور مسجل لسه')) + '</div></div></div>';
  }

  function renderGrades(data) {
    var rows = (data.rows || []).map(function (g) {
      return row(esc(g.title), esc(g.date.label) + (g.group ? ' — ' + esc(g.group) : ''),
        '<span class="amount">' + esc(score(g.score)) + ' من ' + esc(score(g.max)) + '</span> ' +
        '<span class="badge ' + (g.percent >= 50 ? 'ok' : 'bad') + '">' + esc(g.percent) + '%</span>');
    }).join('');
    $('view').innerHTML = demoBanner(data) +
      '<div class="stat primary"><div class="label">متوسط الدرجات</div>' +
        '<div class="value">' + (data.average === null ? '—' : esc(data.average) + '%') + '</div>' +
        '<div class="hint">' + esc(count((data.rows || []).length, 'درجة واحدة مسجلة', 'درجتين مسجلتين', 'درجات مسجلة', 'درجة مسجلة')) + '</div></div>' +
      '<div class="section"><div class="section-head"><h2>الدرجات</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (rows || empty('مفيش درجات مسجلة لسه')) + '</div></div></div>';
  }

  function renderPayments(data) {
    var month = data.month || {};
    var student = data.student || {};
    var months = (data.months || []).map(function (m) {
      return row(esc(m.label), esc(count(m.count, 'دفعة واحدة', 'دفعتين', 'دفعات', 'دفعة')),
        '<span class="amount">' + esc(money(m.total)) + '</span>');
    }).join('');
    var rows = (data.rows || []).map(function (p) {
      return row(esc(p.date.label), esc(p.kind_label) + (p.note ? ' — ' + esc(p.note) : ''),
        '<span class="amount">' + esc(money(p.amount)) + '</span>');
    }).join('');
    var status = month.paid === null
      ? '<span class="badge neutral">بالحصة</span>'
      : (month.paid ? '<span class="badge ok">مدفوع</span>' : '<span class="badge bad">غير مدفوع</span>');
    var fee = month.paid === null ? student.session_price : student.monthly_fee;

    $('view').innerHTML = demoBanner(data) +
      '<div class="grid-2">' +
        '<div class="stat primary"><div class="label">' +
          (month.paid === null ? 'طريقة الدفع' : 'اشتراك ' + esc(month.label)) + '</div>' +
          '<div class="value" style="font-size:15px">' + status + '</div>' +
          '<div class="hint">' + esc(month.paid === null ? 'سعر الحصة ' + money(fee) : 'قيمة الاشتراك ' + money(fee)) + '</div></div>' +
        '<div class="stat"><div class="label">دفعت الشهر ده</div>' +
          '<div class="value" style="font-size:17px">' + esc(money(month.month_total)) + '</div>' +
          '<div class="hint">إجمالي كل المدفوع ' + esc(money(month.paid_total)) + '</div></div>' +
      '</div>' +
      '<div class="section"><div class="section-head"><h2>اشتراك ' + esc(month.label) + ' لكل مادة</h2></div>' +
        '<div class="section-body tight"><div class="rows">' +
        (subjectRows(month.subjects) || empty('مفيش مواد مسجلة')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>المدفوعات بالشهر</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (months || empty('مفيش مدفوعات مسجلة لسه')) + '</div></div></div>' +
      '<div class="section"><div class="section-head"><h2>كل الدفعات</h2></div>' +
        '<div class="section-body tight"><div class="rows">' + (rows || empty('مفيش مدفوعات مسجلة لسه')) + '</div></div></div>';
  }

  function renderCard(data) {
    var student = data.student || {};
    var center = data.center || {};
    var meta = student.group || 'مش متسجل';
    if (student.stage && meta.indexOf(student.stage) < 0) { meta += ' — ' + student.stage; }
    $('view').innerHTML = demoBanner(data) +
      '<div class="student-card">' +
        '<div class="sc-top"><div>' +
          '<div class="sc-kicker">رقم الطالب</div>' +
          '<div class="sc-name num">' + esc(student.code) + '</div>' +
          '<div class="sc-meta">' + esc(meta) + '</div>' +
        '</div></div>' +
        '<div class="barcode-box" id="barcode">' + (data.svg || '') + '</div>' +
        '<div class="card-foot"><span>' + esc(center.name || '') + '</span><span>كارت الطالب</span></div>' +
      '</div>' +
      ((data.barcodes || []).length > 1
        ? '<div class="section"><div class="section-head"><h2>باركود كل مادة</h2></div>' +
          '<div class="section-body tight"><div class="rows">' + data.barcodes.map(function (row) {
            return '<div class="row"><div class="main"><div class="title">' + esc(row.label) + '</div>' +
              '<div class="sub num">' + esc(row.code) + '</div></div>' +
              '<div class="side"><div class="barcode-box" style="width:120px">' + (row.svg || '') + '</div></div></div>';
          }).join('') + '</div></div></div>'
        : '') +
      '<div class="section"><div class="section-body"><p class="muted" style="font-size:13px">' +
        'ورّي الكارت ده للإدارة وقت الحضور، أو خلّيهم يكتبوا رقمك <b class="num">' + esc(student.code) + '</b>' +
      '</p></div></div>';
  }

  function bindGo() {
    var buttons = document.querySelectorAll('[data-go]');
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].onclick = function () { openTab(this.getAttribute('data-go')); };
    }
  }

  SM.demoBanner = demoBanner;
  SM.row = row;
  SM.empty = empty;
  SM.subjectRows = subjectRows;
  SM.renderHome = renderHome;
  SM.renderAttendance = renderAttendance;
  SM.renderGrades = renderGrades;
  SM.renderPayments = renderPayments;
  SM.renderCard = renderCard;
  SM.bindGo = bindGo;
})(window.SM = window.SM || {});
