/* teacher — صفحة المدرس: فصوله، الحصة الجاية، وحساب الشهر */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_TEACHER = 'sm.teacher';
  var KEY_ROLE = 'sm.role';
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var api = function () { return SM.api.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var money = function () { return SM.money.apply(this, arguments); };
  var read = function () { return SM.read.apply(this, arguments); };
  var showLogin = function () { return SM.showLogin.apply(this, arguments); };
  var showShell = function () { return SM.showShell.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };

  // ------------------------------------------------------------- the door
  function teacherMode(on) {
    state.teacherLogin = !!on;
    $('teacher-toggle').textContent = on ? 'دخول طالب' : 'دخول مدرس';
    $('code-label').textContent = on ? 'اسم المستخدم' : 'رقم الطالب';
    $('code').setAttribute('placeholder', on ? 't3' : '1001');
    $('login-error').hidden = true;
  }

  function doTeacherLogin(event) {
    if (event) { event.preventDefault(); }
    var server = SM.normalizeServer($('server').value);
    var username = String($('code').value || '').trim();
    var password = String($('password').value || '');
    var box = $('login-error');
    if (!server) { box.textContent = 'اكتب عنوان السيرفر زي http://192.168.1.10:8000'; box.hidden = false; return; }
    if (!username || !password) { box.textContent = 'اكتب اسم المستخدم وكلمة السر.'; box.hidden = false; return; }

    state.server = server;
    state.token = '';
    store('sm.server', server);
    box.hidden = true;
    var button = $('login-btn');
    button.disabled = true;
    button.textContent = 'بيدخل…';

    api('/api/teacher/login/', { method: 'POST', body: { username: username, password: password } },
      function (err, status, data) {
        button.disabled = false;
        button.textContent = 'دخول';
        if (err) {
          box.textContent = err === 'timeout'
            ? 'السيرفر ماردّش. اتأكد إن البرنامج شغّال على اللابتوب.'
            : 'مش قادر أوصل للسيرفر. اتأكد من العنوان ومن نفس شبكة الواي فاي.';
          box.hidden = false;
          return;
        }
        if (status !== 200 || !data || !data.token) {
          box.textContent = (data && data.error) || 'حصلت مشكلة في الدخول (' + status + ').';
          box.hidden = false;
          return;
        }
        enter(data);
      });
  }

  function enter(data) {
    state.role = 'teacher';
    state.token = data.token;
    state.teacher = data.teacher || null;
    store(KEY_ROLE, 'teacher');
    store('sm.token', state.token);
    store(KEY_TEACHER, JSON.stringify(state.teacher || {}));
    $('password').value = '';
    showShell();
    if (data.must_change_password) { changePassword(''); return; }
    openTeacher();
  }

  // ------------------------------------------------------------- the page
  function openTeacher() {
    SM.loading();
    api('/api/teacher/', { method: 'GET' }, function (err, status, data) {
      if (err) { SM.networkError(err); return; }
      if (status === 401) {
        var name = (state.center && state.center.name) || SM.centers.nameOf(state.server);
        showLogin(SM.centers.expiredMessage(name));
        return;
      }
      if (status === 403 && data && data.code === 'must_change_password') {
        changePassword((data && data.error) || '');
        return;
      }
      if (status !== 200 || !data) {
        SM.errorBox('حصلت مشكلة', (data && data.error) || 'السيرفر رد بشكل غير متوقع (' + status + ').',
          openTeacher);
        return;
      }
      renderTeacher(data);
    });
  }

  function classRow(item) {
    var sub = [];
    if (item.days) { sub.push(item.days); }
    if (item.time) { sub.push(item.time); }
    return '<div class="row"><div class="main">' +
      '<div class="title">' + esc(item.name) + '</div>' +
      '<div class="sub">' + esc(sub.join(' • ')) + '</div></div>' +
      '<div class="side">' + (item.next_day
        ? '<span class="badge ok">' + esc(item.next_day) + '</span>'
        : '<span class="badge warn">مفيش مواعيد</span>') + '</div></div>';
  }

  function renderTeacher(data) {
    var teacher = data.teacher || {};
    var month = data.month || {};
    var classes = data.classes || [];
    var head = '<div class="stats">' +
      '<div class="stat primary"><div class="label">حصص ' + esc(month.label) + '</div>' +
      '<div class="value">' + esc(month.sessions) + '</div>' +
      '<div class="hint">الحصص اللي اتحضرت في فصولك</div></div>' +
      '<div class="stat"><div class="label">مستحق ' + esc(month.label) + '</div>' +
      '<div class="value" style="font-size:19px">' + esc(money(month.due)) + '</div>' +
      '<div class="hint">أجر الحصة × الحصص</div></div>' +
      '<div class="stat"><div class="label">فصولي</div>' +
      '<div class="value">' + esc(classes.length) + '</div>' +
      '<div class="hint">' + esc(teacher.subject || 'من غير مادة') + '</div></div>' +
      '</div>';
    var list = classes.length
      ? '<div class="rows">' + classes.map(classRow).join('') + '</div>'
      : '<div class="empty">مفيش فصول مربوطة بحسابك. كلّم إدارة السنتر.</div>';
    $('view').innerHTML = head +
      '<div class="section"><div class="section-head"><h2>فصولي</h2></div>' +
      '<div class="section-body tight">' + list + '</div></div>';
  }

  // --------------------------------------------------- كلمة سر مؤقتة
  function changePassword(message) {
    $('view').innerHTML =
      '<div class="card form">' +
      '<h2 style="font-size:15px">غيّر كلمة السر</h2>' +
      '<p class="muted small">كلمة السر دي مؤقتة. اختار واحدة بتعرفها انت.</p>' +
      '<div id="password-error" class="alert bad" ' + (message ? '' : 'hidden') + '>' + esc(message || '') + '</div>' +
      '<label class="field"><span class="field-label">كلمة السر الحالية</span>' +
      '<input id="password-current" type="password" autocomplete="current-password"></label>' +
      '<label class="field"><span class="field-label">كلمة السر الجديدة</span>' +
      '<input id="password-new" type="password" autocomplete="new-password"></label>' +
      '<label class="field"><span class="field-label">الجديدة تاني</span>' +
      '<input id="password-again" type="password" autocomplete="new-password"></label>' +
      '<button id="password-save" class="btn primary block" type="button">حفظ</button>' +
      '</div>';
    $('password-save').onclick = submitPassword;
  }

  function submitPassword() {
    var current = String($('password-current').value || '');
    var next = String($('password-new').value || '');
    var again = String($('password-again').value || '');
    var box = $('password-error');
    if (next !== again) { box.textContent = 'الجديدة مش متطابقة.'; box.hidden = false; return; }
    $('password-save').disabled = true;
    api('/api/teacher/password/', { method: 'POST', body: { current: current, new: next } },
      function (err, status, data) {
        $('password-save').disabled = false;
        if (err) { box.textContent = 'مش قادر أوصل للسيرفر.'; box.hidden = false; return; }
        if (status !== 200) {
          box.textContent = (data && data.error) || 'حصلت مشكلة (' + status + ').';
          box.hidden = false;
          return;
        }
        SM.toast('تم تغيير كلمة السر.');
        openTeacher();
      });
  }

  function signOutTeacher(message) {
    if (state.token) { api('/api/teacher/logout/', { method: 'POST' }, function () {}); }
    state.role = 'student';
    state.teacher = null;
    state.token = '';
    store(KEY_ROLE, null);
    store('sm.token', null);
    store(KEY_TEACHER, null);
    showLogin(message || '');
  }

  SM.teacherMode = teacherMode;
  SM.signOutTeacher = signOutTeacher;
  SM.doTeacherLogin = doTeacherLogin;
  SM.openTeacher = openTeacher;
  SM.renderTeacher = renderTeacher;
  SM.changePassword = changePassword;
  SM.enterTeacher = enter;
})(window.SM = window.SM || {});
