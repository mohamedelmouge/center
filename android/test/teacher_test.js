// صفحة المدرس على الموبايل: الدخول، فصوله وحساب الشهر، وكلمة السر المؤقتة.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let passed = 0;
const failures = [];
function check(name, ok, extra) {
  if (ok) { passed++; } else { failures.push(name + (extra ? ' -> ' + extra : '')); }
}

const assets = path.join(__dirname, '..', 'assets');

function makePage() {
  const data = {};
  const nodes = {};
  ['view', 'login', 'shell', 'tabbar', 'me-name', 'center-name', 'login-error', 'server', 'code',
    'password', 'login-btn', 'code-label', 'teacher-toggle', 'toast'].forEach(id => {
    nodes[id] = {
      hidden: false, innerHTML: '', textContent: '', value: '', style: {}, disabled: false,
      setAttribute(name, value) { this[name] = value; }, getAttribute(name) { return this[name]; }
    };
  });
  return {
    nodes,
    localStorage: {
      data,
      getItem: key => (Object.prototype.hasOwnProperty.call(data, key) ? data[key] : null),
      setItem: (key, value) => { data[key] = String(value); },
      removeItem: key => { delete data[key]; }
    },
    document: {
      // A screen built with innerHTML gets its buttons looked up by id straight
      // away, so an unknown id becomes a node instead of null.
      getElementById(id) {
        if (!nodes[id]) {
          nodes[id] = { hidden: false, innerHTML: '', textContent: '', value: '', style: {}, disabled: false };
        }
        return nodes[id];
      },
      querySelectorAll: () => [],
      addEventListener() {}
    }
  };
}

function load(page) {
  const window = { localStorage: page.localStorage, scrollTo() {}, setTimeout, clearTimeout };
  const context = { window, document: page.document, setTimeout, clearTimeout, JSON, String, Number, Array, Object };
  vm.createContext(context);
  for (const file of ['js/core.js', 'js/util.js', 'js/teacher.js']) {
    vm.runInContext(fs.readFileSync(path.join(assets, file), 'utf8'), context, { filename: file });
  }
  const SM = context.window.SM;
  SM.calls = [];
  SM.reply = null;
  SM.api = function (path, options, done) {
    SM.calls.push({ path: path, body: options && options.body });
    if (SM.reply) { done.apply(null, SM.reply); }
  };
  SM.normalizeServer = value => String(value || '').trim().replace(/\/+$/, '');
  SM.loading = function () { SM.loaded = true; };
  SM.showShell = function () { SM.shell = true; };
  SM.showLogin = function (message) { SM.loginMessage = message || ''; };
  SM.toast = function (text) { SM.toastText = text; };
  SM.errorBox = function (title) { SM.errorTitle = title; };
  SM.networkError = function () { SM.networkErrorSeen = true; };
  SM.centers = { nameOf: () => 'سنتر النور', expiredMessage: name => 'المفتاح خلص في ' + name + '.' };
  return SM;
}

const page = makePage();
const SM = load(page);

// ---------------------------------------------------------------- the door
SM.teacherMode(true);
check('the toggle turns the form into a teacher sign-in', page.nodes['code-label'].textContent === 'اسم المستخدم');
check('the toggle says how to get back', page.nodes['teacher-toggle'].textContent === 'دخول طالب');
SM.teacherMode(false);
check('the toggle goes back to a student sign-in', page.nodes['code-label'].textContent === 'رقم الطالب');

page.nodes.server.value = 'http://192.168.1.10:8000';
page.nodes.code.value = '';
page.nodes.password.value = '';
SM.doTeacherLogin();
check('a teacher with no username is stopped before any call', SM.calls.length === 0);
check('and is told what is missing', page.nodes['login-error'].hidden === false);

page.nodes.code.value = 't3';
page.nodes.password.value = 'temp-1234';
SM.reply = [null, 200, {
  token: 'tok-1',
  teacher: { name: 'أستاذ أحمد', subject: 'رياضيات' },
  must_change_password: false
}];
SM.doTeacherLogin();
const loginCall = SM.calls.filter(c => c.path === '/api/teacher/login/')[0];
check('the teacher signs in through the teacher door', !!loginCall);
check('the sign-in carries the typed username and password',
  loginCall && loginCall.body.username === 't3' && loginCall.body.password === 'temp-1234');
check('the role is remembered as teacher', SM.state.role === 'teacher' && page.localStorage.data['sm.role'] === 'teacher');
check('the token is kept', SM.state.token === 'tok-1' && page.localStorage.data['sm.token'] === 'tok-1');
check('his name is kept for the header', JSON.parse(page.localStorage.data['sm.teacher']).name === 'أستاذ أحمد');
check('the shell comes up', SM.shell === true);
check('his page is requested after signing in', SM.calls[SM.calls.length - 1].path === '/api/teacher/');

// ---------------------------------------------------------------- the page
SM.renderTeacher({
  teacher: { name: 'أستاذ أحمد', subject: 'رياضيات' },
  month: { label: 'ديسمبر', sessions: 12, due: { label: '٦٠٠ جنيه' } },
  classes: [
    { name: 'رياضيات ٣', days: 'السبت والثلاثاء', time: '17:00', next_day: 'السبت ٢٧ ديسمبر' },
    { name: 'رياضيات ٤', days: '', time: '', next_day: '' }
  ]
});
const html = page.nodes.view.innerHTML;
check('the page shows the month sessions', html.indexOf('12') > -1);
check('the page shows what the month owes him', html.indexOf('٦٠٠ جنيه') > -1);
check('the page lists his classes', html.indexOf('رياضيات ٣') > -1 && html.indexOf('رياضيات ٤') > -1);
check('the page shows the next meeting', html.indexOf('السبت ٢٧ ديسمبر') > -1);
check('a class with no schedule says so', html.indexOf('مفيش مواعيد') > -1);
check('the page has no money management on it', html.indexOf('تحصيل') === -1 && html.indexOf('دفع') === -1);

SM.renderTeacher({ teacher: {}, month: {}, classes: [] });
check('a teacher with no classes is told to ask the center',
  page.nodes.view.innerHTML.indexOf('مفيش فصول مربوطة') > -1);

// --------------------------------------------------- كلمة سر مؤقتة
SM.changePassword('كلمة السر دي مؤقتة.');
check('the password screen has the three fields',
  page.nodes.view.innerHTML.indexOf('password-current') > -1 &&
  page.nodes.view.innerHTML.indexOf('password-new') > -1 &&
  page.nodes.view.innerHTML.indexOf('password-again') > -1);

SM.reply = [null, 200, { ok: true }];
SM.enterTeacher({ token: 'tok-2', teacher: { name: 'أستاذ أحمد' }, must_change_password: true });
check('a temporary password goes straight to the change screen',
  page.nodes.view.innerHTML.indexOf('password-current') > -1);

// ---------------------------------------------------------------- leaving
SM.signOutTeacher('خرجت من الحساب.');
check('signing out goes through the teacher door', SM.calls[SM.calls.length - 1].path === '/api/teacher/logout/');
check('signing out forgets the role', SM.state.role === 'student' && !page.localStorage.data['sm.role']);
check('signing out forgets the token', !page.localStorage.data['sm.token']);

console.log(passed + ' passed, ' + failures.length + ' failed');
if (failures.length) {
  failures.forEach(f => console.log('  ✘ ' + f));
  process.exit(1);
}
