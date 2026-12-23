/* parents */
(function (SM) {
  'use strict';

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var empty = function () { return SM.empty.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var goBack = function () { return SM.goBack.apply(this, arguments); };
  var load = function () { return SM.load.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var section = function () { return SM.section.apply(this, arguments); };
  var send = function () { return SM.send.apply(this, arguments); };
  var setView = function () { return SM.setView.apply(this, arguments); };
  var subHead = function () { return SM.subHead.apply(this, arguments); };
  var toast = function () { return SM.toast.apply(this, arguments); };

  function linkRow(row) {
    return '<div class="row"><div class="main">' +
      '<div class="title">' + esc(row.student) + ' — ' + esc(row.parent) + '</div>' +
      '<div class="sub">كود ' + esc(row.code) + ' • <span dir="ltr">' + esc(row.phone || '') + '</span>' +
      (row.relation ? ' • ' + esc(row.relation) : '') + '</div></div>' +
      '<div class="side"><button class="btn small" type="button" data-act="parent-unlink" data-id="' + esc(row.id) + '">فك</button></div></div>';
  }

  function accountRow(row) {
    return '<div class="row"><div class="main"><div class="title">' + esc(row.name || row.phone) + '</div>' +
      '<div class="sub" dir="ltr">' + esc(row.phone) + '</div></div></div>';
  }

  function screenParents() {
    load('/api/manage/parents/', function (data) {
      var links = data.links || [];
      var accounts = data.accounts || [];
      var head = '<div class="card" style="padding:10px 12px"><div class="pill-row">' +
        '<button class="btn small primary" type="button" data-act="parent-new-account">حساب ولي أمر</button>' +
        '<button class="btn small" type="button" data-act="parent-new-link">ربط طالب</button>' +
        '</div><p class="small muted" style="margin:8px 0 0">ولي الأمر بيدخل بموبايله وكلمة السر، وبيشوف الطالب اللي مربوط بيه بس.</p></div>';
      setView(head +
        section('الروابط (' + links.length + ')', links.length
          ? '<div class="rows">' + links.map(linkRow).join('') + '</div>'
          : empty('مفيش طالب مربوط بولي أمر لسه')) +
        section('الحسابات (' + accounts.length + ')', accounts.length
          ? '<div class="rows">' + accounts.map(accountRow).join('') + '</div>'
          : empty('مفيش حسابات أولياء أمور')));
    });
  }

  function openAccountForm() {
    setView(subHead('حساب ولي أمر') +
      '<div class="card form">' +
      '<label class="field"><span class="field-label">الموبايل</span>' +
      '<input id="par-phone" type="tel" dir="ltr" placeholder="01xxxxxxxxx"></label>' +
      '<label class="field"><span class="field-label">الاسم</span>' +
      '<input id="par-name" type="text" maxlength="150"></label>' +
      '<label class="field"><span class="field-label">كلمة السر</span>' +
      '<input id="par-password" type="password" placeholder="8 حروف على الأقل">' +
      '<span class="field-hint">قولها لولي الأمر، وهو بيغيّرها بعدين من حسابه.</span></label>' +
      '<button class="btn primary block" type="button" data-act="parent-save-account">اعمل الحساب</button>' +
      '</div>');
  }

  function saveAccount() {
    var body = {
      phone: String(($('par-phone') || {}).value || '').trim(),
      name: String(($('par-name') || {}).value || '').trim(),
      password: String(($('par-password') || {}).value || '')
    };
    if (!body.phone || !body.password) { toast('اكتب الموبايل وكلمة السر'); return; }
    send('/api/manage/parents/account/', body, function (status, data) {
      if (status !== 200 || !data) { toast((data && data.error) || 'الحساب ماعملش'); return; }
      toast('الحساب اتعمل');
      goBack();
      refreshCurrent();
    });
  }

  function openLinkForm() {
    setView(subHead('ربط طالب بولي أمر') +
      '<div class="card form">' +
      '<label class="field"><span class="field-label">الطالب</span>' +
      '<input id="link-student" type="text" placeholder="كود الطالب أو موبايله">' +
      '<span class="field-hint">اكتب كود الطالب زي ما هو في ملفه.</span></label>' +
      '<label class="field"><span class="field-label">موبايل ولي الأمر</span>' +
      '<input id="link-phone" type="tel" dir="ltr"></label>' +
      '<label class="field"><span class="field-label">صلة القرابة</span>' +
      '<input id="link-relation" type="text" placeholder="الأب / الأم / أخ"></label>' +
      '<button class="btn primary block" type="button" data-act="parent-save-link">اربط</button>' +
      '</div>');
  }

  function saveLink() {
    var body = {
      student: String(($('link-student') || {}).value || '').trim(),
      phone: String(($('link-phone') || {}).value || '').trim(),
      relation: String(($('link-relation') || {}).value || '').trim()
    };
    if (!body.student || !body.phone) { toast('اكتب الطالب وموبايل ولي الأمر'); return; }
    send('/api/manage/parents/link/', body, function (status, data) {
      if (status !== 200 || !data) { toast((data && data.error) || 'الربط ماحصلش'); return; }
      toast('اتربط');
      goBack();
      refreshCurrent();
    });
  }

  function unlink(id) {
    send('/api/manage/parents/unlink/', { id: Number(id) }, function (status, data) {
      if (status !== 200 || !data) { toast('مش قادر أفك الربط'); return; }
      toast('الربط اتفك');
      refreshCurrent();
    });
  }

  SM.screenParents = screenParents;
  SM.openAccountForm = openAccountForm;
  SM.saveAccount = saveAccount;
  SM.openLinkForm = openLinkForm;
  SM.saveLink = saveLink;
  SM.unlinkParent = unlink;
})(window.SM = window.SM || {});
